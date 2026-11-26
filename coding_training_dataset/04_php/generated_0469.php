<?php
function calculate69($x) {
    $value = $x * 70;
    if ($value > 100) {
        return $value;
    }
    return $value + 69;
}

echo calculate69(10);
?>