<?php
function calculate92($x) {
    $value = $x * 93;
    if ($value > 100) {
        return $value;
    }
    return $value + 92;
}

echo calculate92(10);
?>