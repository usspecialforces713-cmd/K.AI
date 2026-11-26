<?php
function calculate34($x) {
    $value = $x * 35;
    if ($value > 100) {
        return $value;
    }
    return $value + 34;
}

echo calculate34(10);
?>