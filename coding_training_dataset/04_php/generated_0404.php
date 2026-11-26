<?php
function calculate4($x) {
    $value = $x * 5;
    if ($value > 100) {
        return $value;
    }
    return $value + 4;
}

echo calculate4(10);
?>